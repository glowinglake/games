import { Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import { nakedHumanFeature } from '@mir2/shared/game/feature';
import {
  CS_BUBBLE,
  CS_GREEN_POISON,
  CS_HIDE,
  CS_RED_POISON,
  CS_STONE,
  STATE_OPENHEATH,
  STATE_STONE_MODE,
} from '@mir2/shared/game/magic';
import { makeMonsterFeature } from '@mir2/shared/game/monsters';
import type { FrameTexture } from '../assets/libLoader';
import { moveClock, SAY_DURATION_MS, SAY_MAX_LINES, SAY_WRAP_WIDTH } from './actor';
import { ActorSprite, OverheadHpBar, shouldShowHpBar, statusVisual } from './actorSprite';
import { HA, MA11, MA14, MA26, MA27, MA28, MA30 } from './frames';
import { HumanActor, WAR_MODE_MS } from './humanActor';
import { MonsterActor } from './monsterActor';
import { MonsterSprite } from './monsterSprite';

const HEN = makeMonsterFeature(11, 0, 160);
const SCARECROW = makeMonsterFeature(18, 0, 27);
const SKELETON = makeMonsterFeature(23, 0, 37);
const SHINSU = makeMonsterFeature(54, 0, 170);
const HUMAN = nakedHumanFeature(0, 3);

describe('Actor defaults', () => {
  it('initializes status = 0, maxHp = 0, openHealth = false', () => {
    const h = new HumanActor(1, 5, 6, 0, HUMAN, 0, true);
    expect([h.status, h.maxHp, h.openHealth]).toEqual([0, 0, false]);
    const m = new MonsterActor(2, 7, 8, 1, HEN, 0);
    expect([m.status, m.maxHp, m.openHealth]).toEqual([0, 0, false]);
  });
});

describe('HumanActor speed', () => {
  it('a bot (slow) is not on the fast player tick: its hit plays at the Delphi frame time', () => {
    moveClock.playerSpeed = 1.5;
    try {
      const fast = new HumanActor(1, 5, 6, 0, HUMAN, 0);
      const bot = new HumanActor(2, 5, 6, 0, HUMAN, 0);
      bot.slow = true;
      expect([fast.isPlayer, bot.isPlayer]).toEqual([true, false]);
      for (const h of [fast, bot]) {
        h.enqueue({ action: 'hit', x: 5, y: 6, dir: 0 });
        h.moveTick(100);
      }
      fast.update(100 + 171);
      bot.update(100 + 171);
      expect(fast.n).toBeGreaterThan(bot.n);
    } finally {
      moveClock.playerSpeed = 1;
    }
  });
});

describe('bot tag over the HP bar', () => {
  it('shows Lv, job and concise status for a bot, nothing for a player or a dead bot', () => {
    const bot = new HumanActor(2, 5, 6, 0, HUMAN, 0);
    Object.assign(bot, { slow: true, botLevel: 27, botJob: 2 });
    expect(bot.overheadTag).toBe('Lv27 道');
    bot.botState = 1;
    expect(bot.overheadTag).toBe('Lv27 道 刷');
    bot.botState = 2;
    expect(bot.overheadTag).toBe('Lv27 道 行');
    expect(new HumanActor(3, 5, 6, 0, HUMAN, 0).overheadTag).toBe('');
    const bar = new OverheadHpBar();
    bar.update(bot, 100, 100);
    expect([bar.tagText.visible, bar.tagText.text]).toEqual([true, 'Lv27 道 行']);
    bot.death = true;
    bar.update(bot, 100, 100);
    expect(bar.tagText.visible).toBe(false);
  });
});

describe('MonsterActor (Actor.pas TActor)', () => {
  it('uses the RaceImg table and the Appr library and offset', () => {
    const m = new MonsterActor(5, 10, 10, 2, SCARECROW, 0);
    expect([m.raceImg, m.appr, m.library, m.offset, m.table]).toEqual([18, 27, 'mon3', 2520, MA14]);
    expect(m.bodyIndex(m.frame(0))).toBe(2520 + 0 + 2 * 10);
  });

  it('赤月恶魔 (RaceImg 34) uses direction 0 for every frame, like TBigHeartMon (it vanished while attacking)', () => {
    const m = new MonsterActor(5, 10, 10, 5, makeMonsterFeature(34, 0, 131), 0);
    expect(m.frame(0)).toBe(MA30.stand.start);
    m.enqueue({ action: 'hit', x: 10, y: 10, dir: 5 });
    m.moveTick(100);
    m.update(350);
    expect(m.frame(350)).toBe(MA30.attack.start + 2);
    expect(m.dir).toBe(5);
  });

  it('plays the attack frames every ftime ms, then stands', () => {
    const m = new MonsterActor(5, 10, 10, 0, HEN, 0);
    m.enqueue({ action: 'hit', x: 10, y: 10, dir: 3 });
    m.moveTick(100);
    expect([m.action, m.dir]).toEqual(['hit', 3]);
    m.update(350);
    expect(m.frame(350)).toBe(MA11.attack.start + 3 * 10 + 2);
    m.update(700);
    expect(m.isIdle()).toBe(true);
  });

  it('SM_NOWDEATH plays die and then holds the last die frame; later messages are ignored', () => {
    const m = new MonsterActor(5, 10, 10, 1, HEN, 0);
    m.enqueue({ action: 'die', x: 10, y: 10, dir: 1 });
    m.moveTick(100);
    expect([m.action, m.death]).toEqual(['die', true]);
    m.update(100 + 140 * 10);
    expect(m.action).toBe('stand');
    const last = MA11.die.start + 1 * 10 + 9;
    expect(m.frame(5000)).toBe(last);
    m.enqueue({ action: 'walk', x: 11, y: 10, dir: 2 });
    m.moveTick(5100);
    expect([m.x, m.frame(5100)]).toEqual([10, last]);
  });

  it('SM_DEATH shows the corpse at once', () => {
    const m = new MonsterActor(5, 10, 10, 0, HEN, 0);
    m.enqueue({ action: 'death', x: 10, y: 10, dir: 4 });
    m.moveTick(100);
    expect([m.death, m.action, m.frame(100)]).toEqual([true, 'stand', MA11.die.start + 4 * 10 + 9]);
  });

  it('a newer SM_STRUCK replaces a waiting one and cancels a plain hit of another actor', () => {
    const m = new MonsterActor(5, 10, 10, 0, HEN, 0);
    m.enqueue({ action: 'hit', x: 10, y: 10, dir: 0 });
    m.moveTick(100);
    m.enqueue({ action: 'struck', x: 0, y: 0, dir: 0 });
    m.enqueue({ action: 'struck', x: 0, y: 0, dir: 0 });
    expect([m.action, m.queue.length]).toEqual(['stand', 1]);
    m.moveTick(200);
    expect([m.action, m.x, m.y]).toEqual(['struck', 10, 10]);
    m.update(200 + 200 * 2);
    expect(m.isIdle()).toBe(true);
  });

  it('SM_DIGUP plays directionless appear frames on Skeleton (MA14) and Shinsu (MA28), then stands', () => {
    const skel = new MonsterActor(10, 12, 14, 5, SKELETON, 0);
    skel.enqueue({ action: 'digup', x: 12, y: 14, dir: 5 });
    skel.moveTick(100);
    expect([skel.action, skel.dir]).toEqual(['digup', 5]);
    expect(skel.bodyIndex(skel.frame(100))).toBe(2520 + 340);
    skel.update(100 + 450);
    expect(skel.bodyIndex(skel.frame(550))).toBe(2520 + 344);
    skel.update(100 + 1000);
    expect(skel.action).toBe('stand');
    expect(skel.frame(1400)).toBe(MA14.stand.start + 5 * 10);

    const shinsu = new MonsterActor(11, 15, 16, 5, SHINSU, 0);
    shinsu.enqueue({ action: 'digup', x: 15, y: 16, dir: 5 });
    shinsu.moveTick(100);
    expect(shinsu.bodyIndex(shinsu.frame(100))).toBe(MA28.digup!.start);
    shinsu.update(100 + 900);
    expect(shinsu.bodyIndex(shinsu.frame(1000))).toBe(MA28.digup!.start + 9);
    shinsu.update(100 + 1000);
    expect(shinsu.action).toBe('stand');
    expect(shinsu.frame(1400)).toBe(MA28.stand.start + 5 * 10);
  });
});

describe('Shoulder Dash rush, rushKung, and SM_BACKSTEP', () => {
  it('rush moves 1 cell over 3 moveTicks with smooth shift and alternates rushLeft / rushRight', () => {
    const me = new HumanActor(1, 10, 10, 2, HUMAN, 0, true);
    me.enqueue({ action: 'rush', x: 11, y: 10, dir: 2 });
    me.enqueue({ action: 'rush', x: 12, y: 10, dir: 2 });

    // First rush: rushLeft (start 128).
    me.moveTick(100);
    expect([me.action, me.x, me.y, me.dir]).toEqual(['rush', 11, 10, 2]);
    expect(me.view(100)).toEqual({ rx: 10, ry: 10, shiftX: 16, shiftY: 0, frame: HA.rushLeft.start + 2 * 8 + 0 });
    me.moveTick(200);
    expect(me.view(200)).toEqual({ rx: 11, ry: 10, shiftX: -16, shiftY: 0, frame: HA.rushLeft.start + 2 * 8 + 1 });
    me.moveTick(300);
    expect(me.view(300)).toEqual({ rx: 11, ry: 10, shiftX: 0, shiftY: 0, frame: HA.rushLeft.start + 2 * 8 + 2 });

    // Next tick ends rush #1 and starts rush #2: rushRight (start 131).
    me.moveTick(400);
    expect([me.action, me.x, me.y]).toEqual(['rush', 12, 10]);
    expect(me.view(400)).toEqual({ rx: 11, ry: 10, shiftX: 16, shiftY: 0, frame: HA.rushRight.start + 2 * 8 + 0 });
    me.moveTick(500);
    expect(me.view(500).frame).toBe(HA.rushRight.start + 2 * 8 + 1);
    me.moveTick(600);
    expect(me.view(600)).toEqual({ rx: 12, ry: 10, shiftX: 0, shiftY: 0, frame: HA.rushRight.start + 2 * 8 + 2 });
    me.moveTick(700);
    expect(me.isIdle()).toBe(true);
  });

  it('rushKung bumps toward the blocked cell in front and stays on the actor cell', () => {
    const me = new HumanActor(1, 10, 10, 0, HUMAN, 0, true);
    // Server sends frontPosition (11, 10) in SM_RUSHKUNG Param/Tag while the dasher stays at (10, 10).
    me.enqueue({ action: 'rushKung', x: 11, y: 10, dir: 2 });
    me.moveTick(100);
    expect([me.action, me.x, me.y, me.dir]).toEqual(['rushKung', 10, 10, 2]);
    expect(me.view(100)).toEqual({ rx: 10, ry: 10, shiftX: 8, shiftY: 0, frame: HA.run.start + 2 * 8 + 0 });
    me.moveTick(200);
    expect(me.view(200)).toEqual({ rx: 10, ry: 10, shiftX: 16, shiftY: 0, frame: HA.run.start + 2 * 8 + 1 });
    me.moveTick(300);
    expect(me.view(300)).toEqual({ rx: 10, ry: 10, shiftX: 0, shiftY: 0, frame: HA.run.start + 2 * 8 + 2 });
    me.moveTick(400);
    expect([me.action, me.x, me.y]).toEqual(['stand', 10, 10]);
  });

  it('backstep pushes 1 cell backward to (m.x, m.y) keeping facing m.dir with reversed walk frames', () => {
    // Pushed east from (10, 10) to (11, 10) while facing west (dir = 6, backDir = 2).
    const m = new HumanActor(2, 10, 10, 6, HUMAN, 0);
    m.enqueue({ action: 'backstep', x: 11, y: 10, dir: 6 });
    m.moveTick(100);
    expect([m.action, m.x, m.y, m.dir]).toEqual(['backstep', 11, 10, 6]);
    expect(m.view(100)).toEqual({ rx: 10, ry: 10, shiftX: 16, shiftY: 0, frame: HA.walk.start + 6 * 8 + 4 });
    m.moveTick(200);
    expect(m.view(200)).toEqual({ rx: 11, ry: 10, shiftX: -16, shiftY: 0, frame: HA.walk.start + 6 * 8 + 2 });
    m.moveTick(300);
    expect(m.view(300)).toEqual({ rx: 11, ry: 10, shiftX: 0, shiftY: 0, frame: HA.walk.start + 6 * 8 + 0 });
    m.moveTick(400);
    expect([m.action, m.x, m.y, m.dir]).toEqual(['stand', 11, 10, 6]);
  });
});

describe('HumanActor hit and war mode', () => {
  it('own hit plays HA.hit at 85 ms per frame, then the war-mode frame for 4 s', () => {
    const me = new HumanActor(1, 10, 10, 4, HUMAN, 0, true);
    me.startOwn({ action: 'hit', x: 10, y: 10, dir: 2 }, 0);
    me.update(170);
    expect(me.frame(170)).toBe(HA.hit.start + 2 * 8 + 2);
    me.update(510);
    expect(me.action).toBe('stand');
    expect(me.frame(1000)).toBe(HA.warMode.start + 2 * 1);
    // Idle since 510: floor((4600 - 510 - 200) / 500) % 4 = 3.
    expect(me.frame(WAR_MODE_MS + 600)).toBe(HA.stand.start + 2 * 8 + 3);
  });

  it('the own struck frame time comes from the level: max(80, 200 - level * 5)', () => {
    const me = new HumanActor(1, 10, 10, 4, HUMAN, 0, true);
    me.struckFrameMs = Math.max(80, 200 - 10 * 5);
    me.enqueue({ action: 'struck', x: 0, y: 0, dir: 0 });
    me.moveTick(100);
    me.update(100 + 150 * 3 - 1);
    expect(me.action).toBe('struck');
    me.update(100 + 150 * 3);
    expect(me.isIdle()).toBe(true);
  });
});

describe('statusVisual and shouldShowHpBar (Actor.pas:2017-2049, DrawScrn.pas:306-320)', () => {
  it('applies Delphi tint priority and CS_HIDE alpha', () => {
    expect(statusVisual(0)).toEqual({ tint: 0xffffff, grayscale: false, alpha: 1 });
    expect(statusVisual(CS_GREEN_POISON)).toEqual({ tint: 0x55ff55, grayscale: false, alpha: 1 });
    expect(statusVisual(CS_GREEN_POISON | CS_RED_POISON)).toEqual({ tint: 0xff5555, grayscale: false, alpha: 1 });
    expect(statusVisual(CS_RED_POISON | 0x20000000)).toEqual({ tint: 0x6688ff, grayscale: false, alpha: 1 });
    expect(statusVisual(0x20000000 | 0x10000000)).toEqual({ tint: 0xffff44, grayscale: false, alpha: 1 });
    expect(statusVisual(0x10000000 | 0x08000000)).toEqual({ tint: 0xff44ff, grayscale: false, alpha: 1 });
    expect(statusVisual(0x08000000 | CS_STONE | CS_GREEN_POISON)).toEqual({
      tint: 0xffffff,
      grayscale: true,
      alpha: 1,
    });
    expect(statusVisual(CS_HIDE | CS_GREEN_POISON)).toEqual({ tint: 0x55ff55, grayscale: false, alpha: 0.5 });
  });

  it('shows overhead HP bar only when openHealth or STATE_OPENHEATH is set, alive, and maxHp > 0', () => {
    expect(shouldShowHpBar({ openHealth: false, status: 0, death: false, maxHp: 100 })).toBe(false);
    expect(shouldShowHpBar({ openHealth: true, status: 0, death: false, maxHp: 0 })).toBe(false);
    expect(shouldShowHpBar({ openHealth: true, status: 0, death: true, maxHp: 100 })).toBe(false);
    expect(shouldShowHpBar({ openHealth: true, status: 0, death: false, maxHp: 100 })).toBe(true);
    expect(shouldShowHpBar({ openHealth: false, status: STATE_OPENHEATH, death: false, maxHp: 50 })).toBe(true);
  });
});

describe('ActorSprite and MonsterSprite overlays, status filters, and overhead HP bars', () => {
  const fakeTex = (offX = 4, offY = -40): FrameTexture => ({
    texture: Texture.EMPTY,
    width: 48,
    height: 64,
    offX,
    offY,
  });

  it('supports HumanLibraries (with optional magic/magic2), additive overlays, tints, CS_HIDE, and HP bar', () => {
    const emptyIndices = new Set<number>([940]);
    const lib = { frame: (idx: number) => (emptyIndices.has(idx) ? null : fakeTex(idx % 7, -30)) };

    // Backward-compatible without magic/magic2: overlays stay hidden cleanly.
    const basic = new ActorSprite({ body: lib, hair: lib, weapon: lib });
    const me = new HumanActor(1, 10, 10, 2, HUMAN, 0, true);
    me.status = CS_BUBBLE;
    basic.sync(me);
    expect(basic.bodySprite.visible).toBe(true);
    expect(basic.bubbleSprite.visible).toBe(false);
    basic.destroy();

    // With magic and magic2 provided:
    const sprite = new ActorSprite({ body: lib, hair: lib, weapon: lib, magic: lib, magic2: lib });
    expect(sprite.bubbleSprite.blendMode).toBe('add');
    expect(sprite.castSprite.blendMode).toBe('add');
    expect(sprite.hitSprite.blendMode).toBe('add');

    me.hp = 30;
    me.maxHp = 100;
    me.openHealth = true;
    me.status = CS_BUBBLE | CS_RED_POISON | CS_HIDE;
    me.startOwn({ action: 'fireHit', x: 10, y: 10, dir: 2 }, 0);
    sprite.sync(me, 150);

    expect(sprite.bubbleSprite.visible).toBe(true);
    expect(sprite.hitSprite.visible).toBe(true);
    expect(sprite.castSprite.visible).toBe(false);
    expect(sprite.hpBarGraphics.visible).toBe(true);
    expect(sprite.bodySprite.tint).toBe(0xff5555);
    expect(sprite.root.children[0].alpha).toBe(0.5);

    // CS_STONE overrides poison tint (grayscale flag in statusVisual; filter skipped cleanly without DOM canvas).
    me.status = CS_STONE | CS_GREEN_POISON;
    sprite.sync(me, 200);
    expect(sprite.bodySprite.tint).toBe(0xffffff);
    expect(statusVisual(me.status).grayscale).toBe(true);

    // Empty magic frame (e.g. index 940 for Effect 8) hides cast overlay cleanly without crashing.
    me.startOwn({ action: 'spell', x: 10, y: 10, dir: 2, effect: 8, magicId: 10 }, 300);
    sprite.sync(me, 300);
    expect(sprite.castSprite.visible).toBe(false);

    // Non-empty magic2 frame (Effect 9 Thunderbolt -> index 20) shows cast overlay.
    me.startOwn({ action: 'spell', x: 10, y: 10, dir: 2, effect: 9, magicId: 11 }, 400);
    sprite.sync(me, 400);
    expect(sprite.castSprite.visible).toBe(true);
    sprite.destroy();
  });

  it('MonsterSprite handles empty frames cleanly, applies status tints/hide, and renders HP bar', () => {
    let returnNull = true;
    const ms = new MonsterSprite({
      frame: (_lib, _idx) => (returnNull ? null : fakeTex(2, -45)),
    });
    const shinsu = new MonsterActor(9, 5, 6, 3, SHINSU, 0);
    shinsu.hp = 80;
    shinsu.maxHp = 100;
    shinsu.status = STATE_OPENHEATH | CS_GREEN_POISON | CS_HIDE;

    // Empty frame -> hidden without crashing, HP bar still renders.
    ms.sync(shinsu);
    expect(ms.bodySprite.visible).toBe(false);
    expect(ms.bodyRect()).toBeNull();
    expect(ms.hpBarGraphics.visible).toBe(true);
    expect(ms.bodySprite.tint).toBe(0x55ff55);
    expect(ms.bodySprite.alpha).toBe(0.5);

    // Valid frame -> visible.
    returnNull = false;
    shinsu.enqueue({ action: 'walk', x: 6, y: 6, dir: 2 });
    shinsu.moveTick(100);
    ms.sync(shinsu, 100);
    expect(ms.bodySprite.visible).toBe(true);
    expect(ms.bodyRect()).not.toBeNull();

    // Finish walk and die -> HP bar hides.
    for (let t = 200; t <= 700; t += 100) shinsu.moveTick(t);
    shinsu.enqueue({ action: 'death', x: 6, y: 6, dir: 2 });
    shinsu.moveTick(800);
    ms.sync(shinsu, 800);
    expect(ms.hpBarGraphics.visible).toBe(false);
    ms.destroy();
  });
});

describe('Actor speech bubbles (TActor.Say, Actor.pas:2825-2880, DrawScrn.pas:353)', () => {
  it('stores sayText and sayUntil, expires at SAY_DURATION_MS, and clears on death or empty text', () => {
    expect([SAY_DURATION_MS, SAY_MAX_LINES, SAY_WRAP_WIDTH]).toEqual([4000, 5, 150]);
    const h = new HumanActor(1, 5, 6, 0, HUMAN, 0, true);
    expect([h.sayText, h.sayUntil, h.activeSay(0)]).toEqual(['', 0, null]);

    h.say('hello world', 1000);
    expect(h.sayText).toBe('hello world');
    expect(h.sayUntil).toBe(5000);
    expect(h.activeSay(1000)).toBe('hello world');
    expect(h.activeSay(4999)).toBe('hello world');
    expect(h.activeSay(5000)).toBeNull();

    // Death hides active speech immediately.
    h.say('still talking', 6000);
    expect(h.activeSay(6500)).toBe('still talking');
    h.death = true;
    expect(h.activeSay(6500)).toBeNull();

    // Empty text clears sayText/activeSay.
    h.death = false;
    h.say('', 7000);
    expect([h.sayText, h.activeSay(7000)]).toEqual(['', null]);
  });

  it('truncates newline-split text to SAY_MAX_LINES lines', () => {
    const h = new HumanActor(1, 5, 6, 0, HUMAN, 0, true);
    h.say('line1\r\nline2\nline3\nline4\nline5\nline6\nline7', 100);
    expect(h.sayText).toBe('line1\nline2\nline3\nline4\nline5');
    expect(h.activeSay(100)?.split('\n')).toHaveLength(SAY_MAX_LINES);
  });
});

describe('M6 actor states: SM_ALIVE, SM_DIGDOWN, STATE_STONE_MODE, SabukDoor & SabukWall', () => {
  it('SM_ALIVE revives a dead monster and STATE_STONE_MODE freezes stand idle animation', () => {
    const skel = new MonsterActor(20, 10, 10, 2, SKELETON, 0);
    skel.enqueue({ action: 'death', x: 10, y: 10, dir: 2 });
    skel.moveTick(100);
    expect(skel.death).toBe(true);

    skel.enqueue({ action: 'alive', x: 11, y: 10, dir: 3 });
    skel.moveTick(200);
    expect([skel.death, skel.x, skel.dir, skel.action]).toEqual([false, 11, 3, 'stand']);

    const stoneZuma = new MonsterActor(21, 5, 5, 4, makeMonsterFeature(41, 0, 110), 0);
    stoneZuma.status = STATE_STONE_MODE;
    expect(stoneZuma.frame(5000)).toBe(actionFrameStart(stoneZuma.table.stand, 4));
  });

  it('SabukDoor (raceImg 99) and SabukWall (raceImg 98) map open/close/damage frames', () => {
    const door = new MonsterActor(30, 672, 330, 0, makeMonsterFeature(99, 0, 900), 0);
    expect(door.bodyIndex(door.frame(0))).toBe(80);
    door.enqueue({ action: 'digup', x: 672, y: 330, dir: 7 });
    door.moveTick(100);
    expect(door.bodyIndex(door.frame(100))).toBe(80 + MA26.digup!.start);
    door.update(100 + MA26.digup!.ftime * MA26.digup!.frame);
    expect([door.action, door.dir, door.bodyIndex(door.frame(5000))]).toEqual(['stand', 7, 80 + 61]);

    door.enqueue({ action: 'digdown', x: 672, y: 330, dir: 0 });
    door.moveTick(5100);
    expect(door.bodyIndex(door.frame(5100))).toBe(80 + MA26.critical!.start);
    door.update(5100 + MA26.critical!.ftime * MA26.critical!.frame);
    expect([door.dir, door.bodyIndex(door.frame(9000))]).toEqual([0, 80]);

    const wall = new MonsterActor(31, 624, 278, 2, makeMonsterFeature(98, 0, 901), 0);
    expect(wall.bodyIndex(wall.frame(0))).toBe(168 + 2);
    wall.enqueue({ action: 'death', x: 624, y: 278, dir: 4 });
    wall.moveTick(100);
    expect(wall.bodyIndex(wall.frame(100))).toBe(168 + 4);
    expect(MA27.stand.start).toBe(0);
  });
});

function actionFrameStart(a: { start: number; frame: number; skip: number }, dir: number): number {
  return a.start + dir * (a.frame + a.skip);
}
