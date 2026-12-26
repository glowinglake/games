import { Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import { makeMonsterFeature } from '@mir2/shared/game/monsters';
import { RCC_MERCHANT } from '@mir2/shared/protocol/idents';
import type { FrameTexture } from '../assets/libLoader';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';
import { SAY_DURATION_MS } from './actor';
import { MonsterActor } from './monsterActor';
import { MonsterSprite } from './monsterSprite';

const fakeTex = (): FrameTexture => ({
  texture: Texture.EMPTY,
  width: 48,
  height: 64,
  offX: 2,
  offY: -45,
});

const HEN = makeMonsterFeature(11, 0, 160);
const NPC_POTION = makeMonsterFeature(RCC_MERCHANT, 0, 1);

describe('MonsterSprite (monsters and town NPCs)', () => {
  it('shows label automatically for RCC_MERCHANT (50) while hiding non-NPC labels unless focused', () => {
    const calls: Array<{ lib: string; idx: number }> = [];
    const ms = new MonsterSprite({
      frame: (lib, idx) => {
        calls.push({ lib, idx });
        return fakeTex();
      },
    });

    const npc = new MonsterActor(10, 291, 610, 4, NPC_POTION, 0);
    npc.name = '边界村小店老板';
    ms.update(npc, 0);

    expect(ms.label.visible).toBe(true);
    expect(ms.label.text).toBe('边界村小店老板');
    expect(ms.label.x).toBe(291 * UNIT_X + 24);
    expect(ms.label.y).toBe(610 * UNIT_Y - 17);
    expect(calls[0]).toEqual({ lib: 'npc', idx: 60 + (4 % 3) * 10 });

    // Empty name hides label even on NPC
    npc.name = '';
    ms.update(npc, 50);
    expect(ms.label.visible).toBe(false);

    // Dead NPC hides label
    npc.name = '边界村小店老板';
    npc.death = true;
    ms.update(npc, 100);
    expect(ms.label.visible).toBe(false);

    // Regular monster hides label unless setNameVisible(true)
    const mon = new MonsterActor(11, 10, 12, 0, HEN, 0);
    mon.name = '鸡';
    ms.update(mon, 0);
    expect(ms.label.visible).toBe(false);
    ms.setNameVisible(true);
    ms.update(mon, 0);
    expect(ms.label.visible).toBe(true);

    ms.destroy();
  });

  it('mounts sayBubble in root and displays/expires overhead speech', () => {
    const ms = new MonsterSprite({ frame: () => fakeTex() });
    const npc = new MonsterActor(12, 291, 610, 1, NPC_POTION, 0);
    npc.name = '铁匠铺老板';
    expect(ms.root.children).toContain(ms.sayBubble.container);

    npc.say('欢迎光临本店', 200);
    ms.update(npc, 1000);
    expect(ms.sayBubble.visible).toBe(true);
    expect(ms.sayBubble.text.text).toBe('欢迎光临本店');
    expect(ms.sayBubble.container.x).toBe(291 * UNIT_X + 24);
    expect(ms.sayBubble.container.y).toBeLessThan(610 * UNIT_Y - 62);

    ms.update(npc, 200 + SAY_DURATION_MS);
    expect(ms.sayBubble.visible).toBe(false);

    npc.name = '沙巴克城墙\\第一防线';
    npc.nameColor = 249;
    ms.update(npc, 5000);
    expect(ms.label.text).toBe('第一防线\n沙巴克城墙');
    expect(ms.label.style.fill).toBe(0xff0000);

    ms.destroy();
    expect(ms.root.destroyed).toBe(true);
  });

  it('keeps the last drawn frame when the next frame is missing from the partial archive art', () => {
    const tex = fakeTex();
    const calls: number[] = [];
    const ms = new MonsterSprite({ frame: (_lib, idx) => (calls.push(idx), calls.length === 1 ? tex : null) });
    const hen = new MonsterActor(11, 10, 10, 0, HEN, 0);
    ms.update(hen, 0);
    const shown = ms.bodyRect();
    expect(shown).toEqual({ x: 10 * UNIT_X + tex.offX, y: 10 * UNIT_Y + tex.offY, w: 48, h: 64 });
    hen.dir = 4;
    ms.update(hen, 0);
    expect(calls).toHaveLength(2);
    expect(calls[1]).not.toBe(calls[0]);
    expect(ms.bodyRect()).toEqual(shown);
  });

  it('draws nothing when no frame of the monster was ever found', () => {
    const ms = new MonsterSprite({ frame: () => null });
    ms.update(new MonsterActor(12, 10, 10, 0, HEN, 0), 0);
    expect(ms.bodyRect()).toBeNull();
  });
});
