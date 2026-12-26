import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { nakedHumanFeature } from '@mir2/shared/game/feature';
import { moveClock } from './actor';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';
import { HumanActor } from './humanActor';

const HUMAN = nakedHumanFeature(0, 0);

/** World pixel of the actor's drawn position. */
function px(a: HumanActor, now: number): { x: number; y: number } {
  const v = a.view(now);
  return { x: v.rx * UNIT_X + v.shiftX, y: v.ry * UNIT_Y + v.shiftY };
}

/** Runs the shared 100 ms move tick like PlayScene: tickAt is the nominal tick time. */
function tick(a: HumanActor, at: number): void {
  moveClock.tickAt = at;
  a.moveTick(at);
}

describe('smooth movement (client option, not Delphi)', () => {
  beforeEach(() => {
    moveClock.smooth = true;
    moveClock.tickAt = 0;
  });
  afterEach(() => {
    moveClock.smooth = false;
    moveClock.tickAt = 0;
  });

  it('a walk glides at constant speed from the old cell to the new one between move ticks', () => {
    const a = new HumanActor(2, 10, 10, 2, HUMAN, 0);
    a.enqueue({ action: 'walk', x: 11, y: 10, dir: 2 });
    tick(a, 100); // the walk begins on this tick (n = 0)
    expect(px(a, 100)).toEqual({ x: 480, y: 320 });
    expect(px(a, 150)).toEqual({ x: 484, y: 320 }); // half of the first 8 px step
    tick(a, 200);
    expect(px(a, 200)).toEqual({ x: 488, y: 320 });
    expect(px(a, 275)).toEqual({ x: 494, y: 320 });
    for (let t = 300; t <= 600; t += 100) tick(a, t);
    expect(px(a, 650)).toEqual({ x: 524, y: 320 });
    tick(a, 700); // the walk ends: standing on the new cell
    expect(a.action).toBe('stand');
    expect(px(a, 700)).toEqual({ x: 528, y: 320 });
  });

  it('keeps the Delphi draw cell (rx, ry): only the pixel shift is smooth', () => {
    const a = new HumanActor(2, 10, 10, 4, HUMAN, 0);
    a.enqueue({ action: 'walk', x: 10, y: 11, dir: 4 });
    tick(a, 100);
    moveClock.smooth = false;
    const delphi = a.view(150);
    moveClock.smooth = true;
    const smooth = a.view(150);
    expect([smooth.rx, smooth.ry, smooth.frame]).toEqual([delphi.rx, delphi.ry, delphi.frame]);
  });

  it('never moves backward or jumps more than one step between frames (walk then run, 16 ms frames)', () => {
    const a = new HumanActor(2, 10, 10, 2, HUMAN, 0);
    a.enqueue({ action: 'walk', x: 11, y: 10, dir: 2 });
    a.enqueue({ action: 'run', x: 13, y: 10, dir: 2 });
    let last = px(a, 0).x;
    let nextTick = 100;
    for (let now = 0; now <= 1600; now += 16) {
      while (nextTick <= now) {
        tick(a, nextTick);
        nextTick += 100;
      }
      const x = px(a, now).x;
      expect(x).toBeGreaterThanOrEqual(last);
      expect(x - last).toBeLessThanOrEqual(16);
      last = x;
    }
    expect(last).toBe(13 * UNIT_X);
  });

  it('an own walk started between ticks reaches the first step at the next tick', () => {
    const me = new HumanActor(1, 10, 10, 2, HUMAN, 0, true);
    moveClock.tickAt = 100;
    me.startOwn({ action: 'walk', x: 11, y: 10, dir: 2 }, 160); // 60 % into the tick
    expect(px(me, 160)).toEqual({ x: 480, y: 320 });
    expect(px(me, 180)).toEqual({ x: 484, y: 320 }); // half of the remaining 40 ms
    tick(me, 200);
    expect(px(me, 200)).toEqual({ x: 488, y: 320 });
  });

  it('keeps sub-pixel float shifts between move ticks for HiDPI smooth scrolling', () => {
    const a = new HumanActor(2, 10, 10, 2, HUMAN, 0);
    a.enqueue({ action: 'walk', x: 11, y: 10, dir: 2 });
    tick(a, 100);
    // 20 ms into a 100 ms tick = 0.2 of an 8 px step -> 480 + 1.6 = 481.6 (not rounded to 482).
    expect(px(a, 120).x).toBeCloseTo(481.6, 5);
  });

  it('smoothly bumps rushKung forward and back instead of snapping', () => {
    const me = new HumanActor(1, 10, 10, 2, HUMAN, 0, true);
    me.enqueue({ action: 'rushKung', x: 11, y: 10, dir: 2 });
    tick(me, 100); // n = 0
    expect(px(me, 150).x).toBeCloseTo(484, 5);
    tick(me, 200); // n = 1
    expect(px(me, 250).x).toBeCloseTo(492, 5);
    tick(me, 300); // n = 2: gliding back from 496 -> 480
    expect(px(me, 350).x).toBeCloseTo(488, 5);
    tick(me, 400);
    expect(px(me, 400).x).toBe(480);
  });

  it('is off by default: the Delphi 8 px steps', () => {
    moveClock.smooth = false;
    const a = new HumanActor(2, 10, 10, 2, HUMAN, 0);
    a.enqueue({ action: 'walk', x: 11, y: 10, dir: 2 });
    tick(a, 100);
    expect(px(a, 100).x).toBe(px(a, 190).x);
  });
});
