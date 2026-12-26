import { Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import { nakedHumanFeature } from '@mir2/shared/game/feature';
import { NAME_COLOR_ALLY_GUILD, NAME_COLOR_PK2 } from '@mir2/shared/game/social';
import type { FrameTexture } from '../assets/libLoader';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';
import { mirRgb } from '../ui/palette';
import { SAY_DURATION_MS, SAY_WRAP_WIDTH } from './actor';
import { ActorSprite, OverheadSayBubble, SmoothVisualState } from './actorSprite';
import { HumanActor } from './humanActor';

const HUMAN = nakedHumanFeature(0, 3);
const fakeTex = (): FrameTexture => ({
  texture: Texture.EMPTY,
  width: 48,
  height: 64,
  offX: 4,
  offY: -40,
});

describe('OverheadSayBubble', () => {
  it('configures Mir2 overhead style, positions above head, and toggles cleanly', () => {
    const bubble = new OverheadSayBubble();
    expect(bubble.visible).toBe(false);
    expect(bubble.container.visible).toBe(false);
    expect(bubble.text.style.fontFamily).toBe('SimSun, monospace');
    expect(bubble.text.style.fontSize).toBe(12);
    expect(bubble.text.style.wordWrap).toBe(true);
    expect(bubble.text.style.wordWrapWidth).toBe(SAY_WRAP_WIDTH);
    expect(bubble.text.style.breakWords).toBe(true);
    expect(bubble.text.style.align).toBe('center');

    bubble.update('欢迎光临!', 480, 320);
    expect(bubble.visible).toBe(true);
    expect(bubble.text.text).toBe('欢迎光临!');
    expect(bubble.container.x).toBe(480 + 24);
    expect(bubble.container.y).toBeLessThan(320 - 62);

    bubble.update(null, 480, 320);
    expect(bubble.visible).toBe(false);

    bubble.update('', 480, 320);
    expect(bubble.visible).toBe(false);
  });
});

describe('ActorSprite speech bubbles', () => {
  it('mounts sayBubble in root, tracks actor position, and expires after SAY_DURATION_MS', () => {
    const lib = { frame: () => fakeTex() };
    const sprite = new ActorSprite({ body: lib, hair: lib, weapon: lib });
    const me = new HumanActor(1, 10, 12, 2, HUMAN, 0, true);
    me.name = 'Tester';

    expect(sprite.root.children).toContain(sprite.sayBubble.container);

    me.say('你好呀', 100);
    sprite.update(me, 500);
    expect(sprite.sayBubble.visible).toBe(true);
    expect(sprite.sayBubble.text.text).toBe('你好呀');
    expect(sprite.sayBubble.container.x).toBe(10 * UNIT_X + 24);
    expect(sprite.sayBubble.container.y).toBeLessThan(12 * UNIT_Y - 62);

    // Expires at 100 + SAY_DURATION_MS
    sprite.update(me, 100 + SAY_DURATION_MS);
    expect(sprite.sayBubble.visible).toBe(false);

    // M6 multi-line guild nameplate + palette nameColor
    me.name = '勇士\\(沙巴克)沙城霸主[掌门]';
    me.nameColor = NAME_COLOR_PK2;
    sprite.update(me, 5000);
    expect(sprite.label.text).toBe('(沙巴克)沙城霸主[掌门]\n勇士');
    expect(sprite.label.style.fill).toBe(mirRgb(NAME_COLOR_PK2));
    expect(sprite.label.y).toBe(12 * UNIT_Y - 31);

    me.name = 'Tester';
    me.nameColor = NAME_COLOR_ALLY_GUILD;
    sprite.update(me, 5100);
    expect(sprite.label.style.fill).toBe(mirRgb(NAME_COLOR_ALLY_GUILD));
    expect(sprite.label.y).toBe(12 * UNIT_Y - 17);

    sprite.destroy();
    expect(sprite.root.destroyed).toBe(true);
  });

  it('SmoothVisualState eases alpha and tint smoothly when enabled, and snaps when off', () => {
    const vis = new SmoothVisualState();
    vis.update(1, 0xffffff, 0, true);
    vis.update(0.5, 0x55ff55, 50, true);
    expect(vis.alpha).toBeLessThan(1);
    expect(vis.alpha).toBeGreaterThan(0.5);
    expect(vis.tint).not.toBe(0xffffff);
    expect(vis.tint).not.toBe(0x55ff55);
    vis.update(0.5, 0x55ff55, 100, false);
    expect([vis.alpha, vis.tint]).toEqual([0.5, 0x55ff55]);
  });
});
