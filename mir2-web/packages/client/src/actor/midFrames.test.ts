// Not Delphi: 技能补帧 / 人物补帧 (moveClock.midFrames / midBody) — ActorView.mid and the `<lib>_mid` lookup.
import { Texture } from 'pixi.js';
import { afterEach, describe, expect, it } from 'vitest';
import { nakedHumanFeature } from '@mir2/shared/game/feature';
import { makeMonsterFeature } from '@mir2/shared/game/monsters';
import type { FrameTexture } from '../assets/libLoader';
import { moveClock } from './actor';
import { ActorSprite, fetchMaybeMid } from './actorSprite';
import { MA11 } from './frames';
import { HumanActor } from './humanActor';
import { MonsterActor } from './monsterActor';

const HEN = makeMonsterFeature(11, 0, 160);
const tex = (offX: number): FrameTexture => ({ texture: Texture.EMPTY, width: 4, height: 4, offX, offY: 0 });

afterEach(() => {
  moveClock.midFrames = false;
  moveClock.midBody = false;
});

describe('ActorView.mid', () => {
  const hitting = (): MonsterActor => {
    const m = new MonsterActor(5, 10, 10, 0, HEN, 0);
    m.enqueue({ action: 'hit', x: 10, y: 10, dir: 3 });
    m.moveTick(100);
    return m;
  };
  const ft = MA11.attack.ftime;
  const at = (m: MonsterActor, t: number): boolean | undefined => {
    m.update(t);
    return m.view(t).mid;
  };

  it('is set in the second half of a frame that has a next frame', () => {
    moveClock.midFrames = true;
    const m = hitting();
    expect(at(m, 100 + ft * 1.2)).toBeUndefined();
    expect(at(m, 100 + ft * 1.6)).toBe(true);
    expect(at(m, 100 + ft * (MA11.attack.frame - 1 + 0.7))).toBeUndefined();
  });

  it('is never set with the setting off, or when standing', () => {
    expect(at(hitting(), 100 + ft * 1.6)).toBeUndefined();
    moveClock.midFrames = true;
    const idle = new MonsterActor(5, 10, 10, 0, HEN, 0);
    expect(idle.view(5_000).mid).toBeUndefined();
  });
});

describe('fetchMaybeMid', () => {
  const lookups: string[] = [];
  const source = (lib: string, index: number): FrameTexture | null => {
    lookups.push(`${lib}:${index}`);
    return lib === 'magic_mid' && index === 7 ? tex(99) : tex(1);
  };

  it('gives the in-between frame when it exists, else the frame itself', () => {
    expect(fetchMaybeMid(source, 'magic', 7, true)).toEqual(tex(99));
    const none = (lib: string): FrameTexture | null => (lib.endsWith('_mid') ? null : tex(1));
    expect(fetchMaybeMid(none, 'magic', 8, true)).toEqual(tex(1));
  });

  it('falls back when the mid library fails to load (async)', async () => {
    const failing = (lib: string): Promise<FrameTexture | null> =>
      lib.endsWith('_mid') ? Promise.reject(new Error('404')) : Promise.resolve(tex(2));
    await expect(fetchMaybeMid(failing, 'magic', 3, true)).resolves.toEqual(tex(2));
  });

  it('does not ask for libraries without a _mid version, nor when mid is false', () => {
    lookups.length = 0;
    fetchMaybeMid(source, 'mon3', 7, true);
    fetchMaybeMid(source, 'hum', 7, false);
    expect(lookups).toEqual(['mon3:7', 'hum:7']);
  });
});

describe('ActorSprite with 人物补帧', () => {
  const swing = (midBody: boolean): string[] => {
    const asked: string[] = [];
    const loader = {
      frame: (lib: string, index: number): Promise<FrameTexture | null> => {
        asked.push(`${lib}:${index}`);
        return Promise.resolve(tex(0));
      },
    };
    const sprite = new ActorSprite(loader as never);
    const me = new HumanActor(1, 10, 12, 2, nakedHumanFeature(0, 3), 0, true);
    me.enqueue({ action: 'hit', x: 10, y: 12, dir: 2 });
    me.moveTick(100);
    moveClock.midFrames = true;
    moveClock.midBody = midBody;
    const t = 100 + 85 * 1.6;
    me.update(t);
    sprite.update(me, t);
    return asked;
  };

  it('loads hum_mid / hair2_mid / weapon_mid in the second half of a hit frame', () => {
    const asked = swing(true);
    expect(asked.some((a) => a.startsWith('hum_mid:'))).toBe(true);
  });

  it('keeps the plain body frames with 人物补帧 off', () => {
    const asked = swing(false);
    expect(asked.some((a) => a.startsWith('hum:'))).toBe(true);
    expect(asked.some((a) => a.includes('_mid:'))).toBe(false);
  });
});
